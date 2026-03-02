// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {LiquidityMiningRewards} from "../src/LiquidityMiningRewards.sol";
import {MockERC20} from "../src/MockERC20.sol";

interface Vm {
    function warp(uint256 newTimestamp) external;
}

contract LiquidityUser {
    function approveToken(MockERC20 token, address spender, uint256 amount) external {
        token.approve(spender, amount);
    }

    function deposit(LiquidityMiningRewards mining, uint256 campaignId, uint256 amount) external {
        mining.deposit(campaignId, amount);
    }

    function withdraw(LiquidityMiningRewards mining, uint256 campaignId, uint256 amount) external {
        mining.withdraw(campaignId, amount);
    }

    function claim(LiquidityMiningRewards mining, uint256 campaignId) external {
        mining.claim(campaignId);
    }

    function exit(LiquidityMiningRewards mining, uint256 campaignId) external {
        mining.exit(campaignId);
    }
}

contract OwnerHelper {
    function createCampaign(
        LiquidityMiningRewards mining,
        address lpToken,
        uint64 startAt,
        uint64 endAt,
        uint96 rewardPerSecond
    ) external {
        mining.createCampaign(lpToken, startAt, endAt, rewardPerSecond);
    }

    function setRewardRate(LiquidityMiningRewards mining, uint256 campaignId, uint96 rewardPerSecond) external {
        mining.setRewardRate(campaignId, rewardPerSecond);
    }
}

contract LiquidityMiningRewardsTest {
    Vm internal constant VM = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));

    MockERC20 internal rewardToken;
    MockERC20 internal lpToken;
    LiquidityMiningRewards internal mining;
    LiquidityUser internal user;
    OwnerHelper internal outsider;

    uint256 internal campaignId;
    uint64 internal startAt;
    uint64 internal endAt;
    uint96 internal constant REWARD_PER_SECOND = 1e15;

    function setUp() public {
        rewardToken = new MockERC20("Reward Token", "RWD", 18);
        lpToken = new MockERC20("LP Token", "LP", 18);
        mining = new LiquidityMiningRewards(address(this), address(rewardToken));
        user = new LiquidityUser();
        outsider = new OwnerHelper();

        rewardToken.mint(address(this), 100_000 ether);
        lpToken.mint(address(user), 1_000 ether);

        rewardToken.approve(address(mining), type(uint256).max);
        mining.fundRewards(50_000 ether);

        startAt = uint64(block.timestamp + 1 days);
        endAt = uint64(startAt + 30 days);
        campaignId = mining.createCampaign(address(lpToken), startAt, endAt, REWARD_PER_SECOND);

        user.approveToken(lpToken, address(mining), type(uint256).max);
    }

    function testDepositAndClaimRewards() public {
        VM.warp(startAt + 1);
        user.deposit(mining, campaignId, 100 ether);

        VM.warp(startAt + 10 days);
        user.claim(mining, campaignId);

        uint256 expectedReward = REWARD_PER_SECOND * (10 days - 1);
        require(rewardToken.balanceOf(address(user)) == expectedReward, "reward claim");
    }

    function testWithdrawReturnsLpAndPreservesPendingRewards() public {
        VM.warp(startAt + 1);
        user.deposit(mining, campaignId, 100 ether);

        VM.warp(startAt + 5 days);
        user.withdraw(mining, campaignId, 40 ether);
        user.claim(mining, campaignId);

        uint256 expectedReward = REWARD_PER_SECOND * (5 days - 1);
        require(lpToken.balanceOf(address(user)) == 940 ether, "lp returned");
        require(rewardToken.balanceOf(address(user)) == expectedReward, "reward claimed");
    }

    function testDepositAfterCampaignEndFails() public {
        VM.warp(endAt + 1);

        (bool success,) =
            address(user).call(abi.encodeWithSelector(user.deposit.selector, mining, campaignId, 10 ether));
        require(!success, "deposit should fail after end");
    }

    function testOnlyOwnerCanCreateCampaignOrUpdateRate() public {
        (bool createSuccess,) = address(outsider)
            .call(
                abi.encodeWithSelector(
                    outsider.createCampaign.selector,
                    mining,
                    address(lpToken),
                    startAt + 40 days,
                    endAt + 40 days,
                    REWARD_PER_SECOND
                )
            );
        require(!createSuccess, "create should fail");

        (bool updateSuccess,) =
            address(outsider).call(abi.encodeWithSelector(outsider.setRewardRate.selector, mining, campaignId, 2e15));
        require(!updateSuccess, "update should fail");
    }

    function testRewardsStopAtCampaignEnd() public {
        VM.warp(startAt + 1);
        user.deposit(mining, campaignId, 100 ether);

        VM.warp(endAt + 10 days);
        user.claim(mining, campaignId);

        uint256 expectedReward = REWARD_PER_SECOND * (endAt - (startAt + 1));
        require(rewardToken.balanceOf(address(user)) == expectedReward, "end capped reward");
    }

    function testPreviewPendingMatchesClaimableRewards() public {
        VM.warp(startAt + 1);
        user.deposit(mining, campaignId, 100 ether);

        VM.warp(startAt + 3 days);
        uint256 preview = mining.previewPendingRewards(campaignId, address(user));
        uint256 expectedReward = REWARD_PER_SECOND * (3 days - 1);
        require(preview == expectedReward, "preview pending");
    }
}
