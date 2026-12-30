// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title SecureVPPGridScheduler
/// @notice Research reference for role-based requests and off-chain data references.
/// @dev Unaudited. Use only in an isolated test environment.
contract SecureVPPGridScheduler {
    enum Role { None, DataOwner, ProxyNode, DataUser, TrustedAuthority }
    enum RequestStatus { Submitted, Approved, KeyPublished, Executed, Rejected, Cancelled }
    struct User {
        Role role;
        string department;
        uint8 clearanceLevel;
        bool acting;
        string pubKeyRef;
    }
    struct SchedulingRequest {
        address dataOwner;
        address dataUser;
        address assignedProxy;
        string cipherTextRef;
        string reKeyRef;
        bytes32 policyHash;
        RequestStatus status;
        uint256 submittedAt;
        uint256 executedAt;
        bool exists;
    }
    address public trustedAuthority;
    mapping(address => User) public users;
    mapping(uint256 => SchedulingRequest) public requests;
    uint256 public nextRequestId;
    event UserRegistered(address indexed account, Role role, string department, uint8 clearanceLevel);
    event UserActiveStatusChanged(address indexed account, bool active);
    event UserMetadataUpdated(address indexed account, string department, uint8 clearanceLevel, string pubKeyRef);
    event UserRoleChanged(address indexed account, Role previousRole, Role newRole);
    event RequestSubmitted(uint256 indexed requestId, address indexed dataOwner, address indexed assignedProxy, address dataUser, string cipherTextRef, bytes32 policyHash);
    event RequestApproved(uint256 indexed requestId, address indexed approver);
    event ReKeyPublished(uint256 indexed requestId, string reKeyRef);
    event RequestExecuted(uint256 indexed requestId, address indexed dataUser);
    event RequestRejected(uint256 indexed requestId, address indexed assignedProxy, address dataUser, string reason);
    event RequestCancelled(uint256 indexed requestId, address indexed requester, string reason);
    event DelegationRevoked(uint256 indexed requestId, address indexed assignedProxy, address indexed requester);
    modifier onlyTrustedAuthority() {
        require(msg.sender == trustedAuthority, "caller is not the trusted authority");
        _;
    }
    modifier onlyRole(Role r) {
        require(users[msg.sender].role == r, "caller does not hold the required role");
        require(users[msg.sender].acting, "caller's account has been deactivated");
        _;
    }
    modifier requestExists(uint256 requestId) {
        require(requests[requestId].exists, "request does not exist");
        _;
    }
    constructor() {
        trustedAuthority = msg.sender;
        users[msg.sender] = User(Role.TrustedAuthority, "TA", 255, true, "");
    }
    function registerUser(
        address account, Role role, string calldata department,
        uint8 clearanceLevel, bool active, string calldata pubKeyRef
    ) external onlyTrustedAuthority {
        require(account != address(0) && account != trustedAuthority, "invalid account");
        require(users[account].role == Role.None, "account already registered");
        require(role == Role.DataOwner || role == Role.ProxyNode || role == Role.DataUser, "invalid role");
        users[account] = User(role, department, clearanceLevel, active, pubKeyRef);
        emit UserRegistered(account, role, department, clearanceLevel);
        emit UserActiveStatusChanged(account, active);
    }
    function updateUserMetadata(
        address account, string calldata department,
        uint8 clearanceLevel, string calldata pubKeyRef
    ) external onlyTrustedAuthority {
        require(users[account].role != Role.None && account != trustedAuthority, "unknown or protected user");
        User storage u = users[account];
        u.department = department;
        u.clearanceLevel = clearanceLevel;
        u.pubKeyRef = pubKeyRef;
        emit UserMetadataUpdated(account, department, clearanceLevel, pubKeyRef);
    }
    function changeUserRole(address account, Role newRole) external onlyTrustedAuthority {
        require(users[account].role != Role.None && account != trustedAuthority, "unknown or protected user");
        require(newRole == Role.DataOwner || newRole == Role.ProxyNode || newRole == Role.DataUser, "invalid role");
        Role oldRole = users[account].role;
        require(oldRole != newRole, "role unchanged");
        users[account].role = newRole;
        emit UserRoleChanged(account, oldRole, newRole);
    }
    function setUserActive(address account, bool active) external onlyTrustedAuthority {
        require(users[account].role != Role.None && account != trustedAuthority, "unknown or protected user");
        users[account].acting = active;
        emit UserActiveStatusChanged(account, active);
    }
    function _requireLiveParticipants(SchedulingRequest storage r) internal view {
        require(users[r.dataOwner].role == Role.DataOwner && users[r.dataOwner].acting, "data owner inactive or changed role");
        require(users[r.dataUser].role == Role.DataUser && users[r.dataUser].acting, "data user inactive or changed role");
        require(users[r.assignedProxy].role == Role.ProxyNode && users[r.assignedProxy].acting, "assigned proxy inactive or changed role");
    }
    function submitRequest(
        address dataUser,
        address assignedProxy,
        string calldata cipherTextRef,
        bytes32 policyHash
    ) external onlyRole(Role.DataOwner) returns (uint256 requestId) {
        require(users[dataUser].role == Role.DataUser, "dataUser is not a registered Data User");
        require(users[dataUser].acting, "dataUser account has been deactivated");
        require(users[assignedProxy].role == Role.ProxyNode, "assignedProxy is not a registered Proxy Node");
        require(users[assignedProxy].acting, "assignedProxy account has been deactivated");
        requestId = nextRequestId++;
        requests[requestId] = SchedulingRequest({
            dataOwner: msg.sender,
            dataUser: dataUser,
            assignedProxy: assignedProxy,
            cipherTextRef: cipherTextRef,
            reKeyRef: "",
            policyHash: policyHash,
            status: RequestStatus.Submitted,
            submittedAt: block.timestamp,
            executedAt: 0,
            exists: true
        });
        emit RequestSubmitted(requestId, msg.sender, assignedProxy, dataUser, cipherTextRef, policyHash);
    }
    function approveRequest(uint256 requestId) external onlyTrustedAuthority requestExists(requestId) {
        SchedulingRequest storage r = requests[requestId];
        require(r.status == RequestStatus.Submitted, "request not in Submitted state");
        _requireLiveParticipants(r);
        r.status = RequestStatus.Approved;
        emit RequestApproved(requestId, msg.sender);
    }
    function publishReKey(uint256 requestId, string calldata reKeyRef) external onlyRole(Role.ProxyNode) requestExists(requestId) {
        SchedulingRequest storage r = requests[requestId];
        require(msg.sender == r.assignedProxy, "caller is not the proxy assigned to this request");
        require(r.status == RequestStatus.Approved, "request not in Approved state");
        _requireLiveParticipants(r);
        require(bytes(reKeyRef).length > 0, "empty rekey reference");
        r.reKeyRef = reKeyRef;
        r.status = RequestStatus.KeyPublished;
        emit ReKeyPublished(requestId, reKeyRef);
    }
    function confirmExecution(uint256 requestId) external requestExists(requestId) {
        SchedulingRequest storage r = requests[requestId];
        require(msg.sender == r.dataUser, "caller is not the designated data user");
        require(users[msg.sender].acting, "caller's account has been deactivated");
        require(r.status == RequestStatus.KeyPublished, "re-encryption key not yet published");
        _requireLiveParticipants(r);
        r.status = RequestStatus.Executed;
        r.executedAt = block.timestamp;
        emit RequestExecuted(requestId, msg.sender);
    }
    function rejectRequest(uint256 requestId, string calldata reason) external onlyTrustedAuthority requestExists(requestId) {
        SchedulingRequest storage r = requests[requestId];
        require(r.status != RequestStatus.Executed, "cannot reject an executed request");
        require(r.status != RequestStatus.Rejected, "request already rejected");
        require(r.status != RequestStatus.Cancelled, "request already cancelled");
        r.status = RequestStatus.Rejected;
        emit RequestRejected(requestId, r.assignedProxy, r.dataUser, reason);
    }
    function _cancelRequest(uint256 requestId, string memory reason) internal {
        SchedulingRequest storage r = requests[requestId];
        require(r.status != RequestStatus.Executed && r.status != RequestStatus.Rejected &&
                r.status != RequestStatus.Cancelled, "request already terminal");
        r.status = RequestStatus.Cancelled;
        emit RequestCancelled(requestId, msg.sender, reason);
    }
    function cancelRequest(uint256 requestId, string calldata reason) external requestExists(requestId) {
        SchedulingRequest storage r = requests[requestId];
        require(msg.sender == trustedAuthority ||
                (msg.sender == r.dataOwner && users[msg.sender].acting && users[msg.sender].role == Role.DataOwner),
                "not authorized to cancel");
        _cancelRequest(requestId, reason);
    }
    function revokeDelegation(uint256 requestId, string calldata reason) external requestExists(requestId) {
        SchedulingRequest storage r = requests[requestId];
        require(msg.sender == trustedAuthority ||
                (msg.sender == r.dataOwner && users[msg.sender].acting && users[msg.sender].role == Role.DataOwner),
                "not authorized to revoke delegation");
        _cancelRequest(requestId, reason);
        emit DelegationRevoked(requestId, r.assignedProxy, msg.sender);
    }
    function getRequest(uint256 requestId) external view requestExists(requestId) returns (SchedulingRequest memory) {
        return requests[requestId];
    }
}
