// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20Minimal} from "./IERC20Minimal.sol";

contract LiquidityMiningRewards {
    error AmountZero();
    error CampaignEnded();
    error CampaignNotFound();
    error CampaignNotStarted();
    error InsufficientPosition();
    error InvalidAddress();
    error InvalidCampaignWindow();
    error NoRewardsAvailable();
    error NotOwner();
    error TransferFailed();

    struct Campaign {
        IERC20Minimal lpToken;
        uint64 startAt;
        uint64 endAt;
        uint96 rewardPerSecond;
        uint64 lastRewardAt;
        uint256 accRewardPerShare;
        uint256 totalDeposits;
        bool exists;
    }

    struct Position {
        uint256 amount;
        uint256 rewardDebt;
        uint256 pendingRewards;
    }

    address public immutable OWNER;
    IERC20Minimal public rewardToken;
    uint256 public campaignCount;

    mapping(uint256 => Campaign) public campaigns;
    mapping(uint256 => mapping(address => Position)) public positions;

    event CampaignCreated(
        uint256 indexed campaignId, address indexed lpToken, uint64 startAt, uint64 endAt, uint96 rewardPerSecond
    );
    event RewardsFunded(address indexed owner, uint256 amount);
    event RewardRateUpdated(uint256 indexed campaignId, uint96 rewardPerSecond);
    event Deposited(uint256 indexed campaignId, address indexed user, uint256 amount);
    event Withdrawn(uint256 indexed campaignId, address indexed user, uint256 amount);
    event Claimed(uint256 indexed campaignId, address indexed user, uint256 rewardAmount);
    event Exited(uint256 indexed campaignId, address indexed user, uint256 amount, uint256 rewardAmount);

    constructor(address owner_, address rewardToken_) {
        if (owner_ == address(0) || rewardToken_ == address(0)) revert InvalidAddress();
        OWNER = owner_;
        rewardToken = IERC20Minimal(rewardToken_);
    }

    modifier onlyOwner() {
        _onlyOwner();
        _;
    }

    function createCampaign(address lpToken, uint64 startAt, uint64 endAt, uint96 rewardPerSecond)
        external
        onlyOwner
        returns (uint256 campaignId)
    {
        if (lpToken == address(0)) revert InvalidAddress();
        if (startAt >= endAt || endAt <= block.timestamp) revert InvalidCampaignWindow();
        if (rewardPerSecond == 0) revert AmountZero();

        campaignId = campaignCount;
        campaigns[campaignId] = Campaign({
            lpToken: IERC20Minimal(lpToken),
            startAt: startAt,
            endAt: endAt,
            rewardPerSecond: rewardPerSecond,
            lastRewardAt: startAt,
            accRewardPerShare: 0,
            totalDeposits: 0,
            exists: true
        });
        campaignCount += 1;

        emit CampaignCreated(campaignId, lpToken, startAt, endAt, rewardPerSecond);
    }

    function fundRewards(uint256 amount) external onlyOwner {
        if (amount == 0) revert AmountZero();
        _safeTransferFrom(rewardToken, msg.sender, address(this), amount);
        emit RewardsFunded(msg.sender, amount);
    }

    function setRewardRate(uint256 campaignId, uint96 rewardPerSecond) external onlyOwner {
        if (rewardPerSecond == 0) revert AmountZero();
        Campaign storage campaign = _getCampaign(campaignId);
        _updateCampaign(campaignId);
        campaign.rewardPerSecond = rewardPerSecond;
        emit RewardRateUpdated(campaignId, rewardPerSecond);
    }

    function deposit(uint256 campaignId, uint256 amount) external {
        if (amount == 0) revert AmountZero();
        Campaign storage campaign = _getCampaign(campaignId);
        if (block.timestamp < campaign.startAt) revert CampaignNotStarted();
        if (block.timestamp >= campaign.endAt) revert CampaignEnded();

        _updateCampaign(campaignId);

        Position storage position = positions[campaignId][msg.sender];
        _accruePosition(position, campaign.accRewardPerShare);

        campaign.totalDeposits += amount;
        position.amount += amount;
        position.rewardDebt = (position.amount * campaign.accRewardPerShare) / 1e12;

        _safeTransferFrom(campaign.lpToken, msg.sender, address(this), amount);

        emit Deposited(campaignId, msg.sender, amount);
    }

    function withdraw(uint256 campaignId, uint256 amount) external {
        if (amount == 0) revert AmountZero();
        Campaign storage campaign = _getCampaign(campaignId);
        _updateCampaign(campaignId);

        Position storage position = positions[campaignId][msg.sender];
        if (amount > position.amount) revert InsufficientPosition();
        _accruePosition(position, campaign.accRewardPerShare);

        position.amount -= amount;
        campaign.totalDeposits -= amount;
        position.rewardDebt = (position.amount * campaign.accRewardPerShare) / 1e12;

        _safeTransfer(campaign.lpToken, msg.sender, amount);

        emit Withdrawn(campaignId, msg.sender, amount);
    }

    function claim(uint256 campaignId) external returns (uint256 rewardAmount) {
        Campaign storage campaign = _getCampaign(campaignId);
        _updateCampaign(campaignId);

        Position storage position = positions[campaignId][msg.sender];
        _accruePosition(position, campaign.accRewardPerShare);

        rewardAmount = position.pendingRewards;
        if (rewardAmount == 0) revert NoRewardsAvailable();

        position.pendingRewards = 0;
        position.rewardDebt = (position.amount * campaign.accRewardPerShare) / 1e12;

        _safeTransfer(rewardToken, msg.sender, rewardAmount);

        emit Claimed(campaignId, msg.sender, rewardAmount);
    }

    function exit(uint256 campaignId) external returns (uint256 amount, uint256 rewardAmount) {
        Campaign storage campaign = _getCampaign(campaignId);
        _updateCampaign(campaignId);

        Position storage position = positions[campaignId][msg.sender];
        _accruePosition(position, campaign.accRewardPerShare);

        amount = position.amount;
        rewardAmount = position.pendingRewards;
        if (amount == 0 && rewardAmount == 0) revert InsufficientPosition();

        if (amount > 0) {
            campaign.totalDeposits -= amount;
        }
        position.amount = 0;
        position.pendingRewards = 0;
        position.rewardDebt = 0;

        if (amount > 0) {
            _safeTransfer(campaign.lpToken, msg.sender, amount);
        }
        if (rewardAmount > 0) {
            _safeTransfer(rewardToken, msg.sender, rewardAmount);
        }

        emit Exited(campaignId, msg.sender, amount, rewardAmount);
    }

    function previewPendingRewards(uint256 campaignId, address user) external view returns (uint256) {
        Campaign storage campaign = _getCampaign(campaignId);
        Position storage position = positions[campaignId][user];

        uint256 accRewardPerShare = campaign.accRewardPerShare;
        uint64 effectiveTime = _effectiveRewardTime(campaign);
        if (effectiveTime > campaign.lastRewardAt && campaign.totalDeposits > 0) {
            uint256 elapsed = effectiveTime - campaign.lastRewardAt;
            uint256 reward = elapsed * campaign.rewardPerSecond;
            accRewardPerShare += (reward * 1e12) / campaign.totalDeposits;
        }

        uint256 accumulated = (position.amount * accRewardPerShare) / 1e12;
        return position.pendingRewards + accumulated - position.rewardDebt;
    }

    function _updateCampaign(uint256 campaignId) internal {
        Campaign storage campaign = _getCampaign(campaignId);
        uint64 effectiveTime = _effectiveRewardTime(campaign);
        if (effectiveTime <= campaign.lastRewardAt) return;

        if (campaign.totalDeposits == 0) {
            campaign.lastRewardAt = effectiveTime;
            return;
        }

        uint256 elapsed = effectiveTime - campaign.lastRewardAt;
        uint256 reward = elapsed * campaign.rewardPerSecond;
        campaign.accRewardPerShare += (reward * 1e12) / campaign.totalDeposits;
        campaign.lastRewardAt = effectiveTime;
    }

    function _accruePosition(Position storage position, uint256 accRewardPerShare) internal {
        if (position.amount > 0) {
            uint256 accumulated = (position.amount * accRewardPerShare) / 1e12;
            position.pendingRewards += accumulated - position.rewardDebt;
        }
    }

    function _effectiveRewardTime(Campaign storage campaign) internal view returns (uint64) {
        if (block.timestamp <= campaign.startAt) {
            return campaign.startAt;
        }
        if (block.timestamp >= campaign.endAt) {
            return campaign.endAt;
        }
        return uint64(block.timestamp);
    }

    function _getCampaign(uint256 campaignId) internal view returns (Campaign storage campaign) {
        campaign = campaigns[campaignId];
        if (!campaign.exists) revert CampaignNotFound();
    }

    function _onlyOwner() internal view {
        if (msg.sender != OWNER) revert NotOwner();
    }

    function _safeTransfer(IERC20Minimal token, address to, uint256 amount) internal {
        bool success = token.transfer(to, amount);
        if (!success) revert TransferFailed();
    }

    function _safeTransferFrom(IERC20Minimal token, address from, address to, uint256 amount) internal {
        bool success = token.transferFrom(from, to, amount);
        if (!success) revert TransferFailed();
    }
}
